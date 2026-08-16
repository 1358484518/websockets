#ifndef DUMMYITEMDELEGATE_H
#define DUMMYITEMDELEGATE_H

#include <QStyledItemDelegate>

// 自定义代理：自己画格子，状态列可下拉编辑
class DummyItemDelegate : public QStyledItemDelegate
{
    Q_OBJECT
public:
    explicit DummyItemDelegate(QObject *parent = nullptr);

    void paint(QPainter *painter,
               const QStyleOptionViewItem &option,
               const QModelIndex &index) const override;

    QSize sizeHint(const QStyleOptionViewItem &option,
                   const QModelIndex &index) const override;

    QWidget *createEditor(QWidget *parent,
                          const QStyleOptionViewItem &option,
                          const QModelIndex &index) const override;
    void setEditorData(QWidget *editor, const QModelIndex &index) const override;
    void setModelData(QWidget *editor,
                      QAbstractItemModel *model,
                      const QModelIndex &index) const override;

private:
    static QColor statusColor(const QString &status);
    void drawCellBackground(QPainter *painter,
                            const QStyleOptionViewItem &option,
                            const QModelIndex &index) const;
    void paintStatus(QPainter *painter,
                     const QStyleOptionViewItem &option,
                     const QString &status) const;
    void paintValue(QPainter *painter,
                    const QStyleOptionViewItem &option,
                    double value) const;
};

#endif // DUMMYITEMDELEGATE_H
