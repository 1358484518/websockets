#include "DummyTableModel.h"

#include <QColor>
#include <QTime>

DummyTableModel::DummyTableModel(int rows, QObject *parent)
    : QAbstractTableModel(parent)
{
    fillDummy(rows);
}

int DummyTableModel::rowCount(const QModelIndex &parent) const
{
    if (parent.isValid())
        return 0;
    return m_rows.size();
}

int DummyTableModel::columnCount(const QModelIndex &parent) const
{
    if (parent.isValid())
        return 0;
    return ColumnCount;
}

QVariant DummyTableModel::data(const QModelIndex &index, int role) const
{
    if (!index.isValid())
        return QVariant();

    const int r = index.row();
    const int c = index.column();
    if (r < 0 || r >= m_rows.size() || c < 0 || c >= ColumnCount)
        return QVariant();

    const Row &row = m_rows.at(r);

    if (role == Qt::DisplayRole || role == Qt::EditRole) {
        switch (c) {
        case ColId:     return row.id;
        case ColName:   return row.name;
        case ColStatus: return row.status;
        case ColValue:  return QString::number(row.value, 'f', 2);
        case ColTime:   return row.time.toString("yyyy-MM-dd hh:mm:ss");
        default:        break;
        }
    }

    if (role == Qt::TextAlignmentRole) {
        if (c == ColId || c == ColValue)
            return int(Qt::AlignRight | Qt::AlignVCenter);
        return int(Qt::AlignLeft | Qt::AlignVCenter);
    }

    if (role == Qt::ForegroundRole && c == ColStatus) {
        if (row.status == QStringLiteral("故障"))
            return QColor(0xc0392b);
        if (row.status == QStringLiteral("充电中"))
            return QColor(0x27ae60);
        if (row.status == QStringLiteral("占用"))
            return QColor(0xd68910);
    }

    return QVariant();
}

bool DummyTableModel::setData(const QModelIndex &index, const QVariant &value, int role)
{
    if (!index.isValid() || role != Qt::EditRole)
        return false;
    if (index.column() != ColStatus)
        return false;

    m_rows[index.row()].status = value.toString();
    emit dataChanged(index, index);
    return true;
}

Qt::ItemFlags DummyTableModel::flags(const QModelIndex &index) const
{
    Qt::ItemFlags f = QAbstractTableModel::flags(index);
    if (index.isValid() && index.column() == ColStatus)
        f |= Qt::ItemIsEditable;
    return f;
}

QVariant DummyTableModel::headerData(int section, Qt::Orientation orientation, int role) const
{
    if (role != Qt::DisplayRole)
        return QVariant();

    if (orientation == Qt::Horizontal) {
        switch (section) {
        case ColId:     return QStringLiteral("编号");
        case ColName:   return QStringLiteral("名称");
        case ColStatus: return QStringLiteral("状态");
        case ColValue:  return QStringLiteral("电量(kWh)");
        case ColTime:   return QStringLiteral("时间");
        default:        break;
        }
    }

    if (orientation == Qt::Vertical)
        return section + 1;

    return QVariant();
}

void DummyTableModel::regenerate(int rows)
{
    beginResetModel();
    fillDummy(rows);
    endResetModel();
}

void DummyTableModel::fillDummy(int n)
{
    static const char *kNames[] = {
        "1号枪", "2号枪", "3号枪", "4号枪",
        "直流桩A", "直流桩B", "交流桩C", "交流桩D"
    };
    static const char *kStatus[] = {
        "空闲", "充电中", "占用", "故障", "离线"
    };

    if (n < 0)
        n = 0;

    m_rows.clear();
    m_rows.reserve(n);

    qsrand(static_cast<uint>(QTime::currentTime().msec() + n * 17 + 1));
    const QDateTime now = QDateTime::currentDateTime();

    for (int i = 0; i < n; ++i) {
        Row row;
        row.id = 1001 + i;
        row.name = QString::fromUtf8(kNames[i % 8]);
        row.status = QString::fromUtf8(kStatus[qrand() % 5]);
        row.value = (qrand() % 5000) / 10.0; // 0.0 ~ 499.9
        row.time = now.addSecs(-(qrand() % 86400));
        m_rows.append(row);
    }
}
